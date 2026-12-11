import ipaddress
import socket
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
import urllib.request
import mimetypes

from fastapi import Header
from fastapi.responses import StreamingResponse
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import yt_dlp

from . import terabox

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, HttpUrl


ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]

app = FastAPI(
    title="Downly API",
    description="Video extraction and download API",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_DOMAINS = [
    "youtube.com", "youtu.be",
    "instagram.com",
    "facebook.com", "fb.watch",
    "tiktok.com",
    "twitter.com", "x.com",
    "reddit.com",
    "vimeo.com",
    "dailymotion.com",
    "pinterest.com",
    *terabox.TERABOX_DOMAINS,
]

DIRECT_EXTENSIONS = (
    ".mp4", ".m4v", ".mov", ".webm", ".mkv"
)

ALLOWED_QUALITIES = [
    360, 480, 720, 1080, 1440, 2160
]

executor = ThreadPoolExecutor(max_workers=2)
jobs = {}
jobs_lock = threading.Lock()


class ExtractRequest(BaseModel):
    url: HttpUrl


class DownloadRequest(BaseModel):
    url: HttpUrl
    quality: int = 480


def validate_url(url: str):
    parsed = urlsplit(url)

    if parsed.scheme not in ("http", "https"):
        raise HTTPException(
            400, "Only HTTP and HTTPS links are supported."
        )

    if not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(400, "Invalid URL.")

    host = parsed.hostname.lower().rstrip(".")

    try:
        ip = ipaddress.ip_address(host)

        if not ip.is_global:
            raise HTTPException(
                400, "Private or local addresses are not allowed."
            )

    except ValueError:
        if host == "localhost" or host.endswith(
            (".local", ".internal")
        ):
            raise HTTPException(
                400, "Local addresses are not allowed."
            )

        is_supported = any(
            host == domain or host.endswith("." + domain)
            for domain in SUPPORTED_DOMAINS
        )

        is_direct = parsed.path.lower().endswith(
            DIRECT_EXTENSIONS
        )

        if not is_supported and not is_direct:
            raise HTTPException(
                400, "This website is not currently supported."
            )

        try:
            addresses = socket.getaddrinfo(host, None)

            for address in addresses:
                resolved_ip = ipaddress.ip_address(
                    address[4][0]
                )

                if not resolved_ip.is_global:
                    raise HTTPException(
                        400, "Private network addresses are blocked."
                    )

        except socket.gaierror:
            raise HTTPException(
                400, "Could not resolve website address."
            )


def get_ydl_options():
    return {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 1,
    }


def clean_temp_directory(temp_dir):
    shutil.rmtree(temp_dir, ignore_errors=True)



@app.get("/")
def home():
    return {
        "status": "ok",
        "service": "Downly API",
        "version": "2.0.0"
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Downly API"}


@app.post("/api/extract")
def extract_video(request: ExtractRequest):
    url = str(request.url)
    validate_url(url)

    if terabox.is_terabox_url(url):
        return terabox.extract(url)

    try:
        with yt_dlp.YoutubeDL(get_ydl_options()) as ydl:
            info = ydl.extract_info(url, download=False)

            if info.get("_type") == "playlist":
                raise HTTPException(
                    400,
                    "Please use a single video link."
                )

            formats = []
            for item in info.get("formats", []):
                height = item.get("height")

                if not item.get("url") or not height:
                    continue
                if item.get("vcodec") == "none":
                    continue

                formats.append({
                    "quality": height,
                    "format_id": item.get("format_id"),
                    "ext": item.get("ext"),
                    "filesize": item.get("filesize") or item.get("filesize_approx"),
                    "has_audio": item.get("acodec") != "none"
                })

            unique = {}
            for item in formats:
                quality = item["quality"]
                if quality not in unique or item["has_audio"]:
                    unique[quality] = item

            return {
                "success": True,
                "video": {
                    "title": info.get("title") or "Untitled video",
                    "thumbnail": info.get("thumbnail"),
                    "duration": info.get("duration"),
                    "uploader": info.get("uploader") or info.get("channel"),
                    "extractor": info.get("extractor_key"),
                    "formats": sorted(
                        unique.values(),
                        key=lambda x: x["quality"]
                    )
                }
            }

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            400,
            f"Could not extract this video: {str(error)[:250]}"
        )


def download_video_task(job_id, url, quality, temp_dir):
    try:
        if terabox.is_terabox_url(url):
            result_file = terabox.download(url, quality, temp_dir)
            with jobs_lock:
                jobs[job_id] = {
                    "status": "completed",
                    "file": result_file,
                    "temp_dir": temp_dir
                }
            return

        output_template = os.path.join(
            temp_dir, "%(title).150s.%(ext)s"
        )

        options = {
            "format": (
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}]/best"
            ),
            "outtmpl": output_template,
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 30,
            "retries": 2,
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([url])

        files = [
            os.path.join(temp_dir, name)
            for name in os.listdir(temp_dir)
            if os.path.isfile(os.path.join(temp_dir, name))
        ]

        if not files:
            raise RuntimeError("Downloaded file was not found.")

        result_file = max(files, key=os.path.getsize)

        with jobs_lock:
            jobs[job_id] = {
                "status": "completed",
                "file": result_file,
                "temp_dir": temp_dir
            }

    except Exception as error:
        clean_temp_directory(temp_dir)

        with jobs_lock:
            jobs[job_id] = {
                "status": "failed",
                "error": str(error)[:250]
            }




@app.get("/api/stream")
def stream_video(url: str, quality: int = 480):
    validate_url(url)

    if quality not in ALLOWED_QUALITIES:
        raise HTTPException(400, "Unsupported video quality.")

    if terabox.is_terabox_url(url):
        return terabox.stream_response(url, quality)

    process = None

    try:
        with yt_dlp.YoutubeDL(get_ydl_options()) as ydl:
            info = ydl.extract_info(url, download=False)

        if info.get("_type") == "playlist":
            raise HTTPException(400, "Please use a single video link.")

        formats = info.get("formats", [])

        videos = [
            f for f in formats
            if f.get("url")
            and f.get("vcodec") != "none"
            and f.get("height")
        ]

        audios = [
            f for f in formats
            if f.get("url")
            and f.get("acodec") != "none"
            and f.get("vcodec") == "none"
        ]

        combined = [
            f for f in videos
            if f.get("acodec") != "none"
        ]

        def quality_key(f):
            return (
                f.get("height") or 0,
                f.get("tbr") or 0
            )

        suitable = [f for f in videos if f["height"] <= quality]

        if combined:
            choices = [f for f in combined if f["height"] <= quality]
            selected = max(choices or combined, key=quality_key)
            inputs = [selected]
            audio_map = "0:a:0"
        elif suitable or videos:
            selected = max(suitable or videos, key=quality_key)

            if not audios:
                raise HTTPException(
                    400, "Separate audio stream is unavailable."
                )

            audio = max(
                audios,
                key=lambda f: f.get("abr") or f.get("tbr") or 0
            )
            inputs = [selected, audio]
            audio_map = "1:a:0"
        else:
            raise HTTPException(400, "No playable video stream found.")

        command = [
            "ffmpeg", "-nostdin", "-hide_banner",
            "-loglevel", "error"
        ]

        for item in inputs:
            headers = item.get("http_headers") or {}
            header_text = "".join(f"{k}: {v}\r\n" for k, v in headers.items())

            if header_text:
                command.extend(["-headers", header_text])

            command.extend(["-i", item["url"]])

        command.extend([
            "-map", "0:v:0",
            "-map", audio_map,
            "-c:a", "aac",
            "-b:a", "128k",
        ])

        vcodec = (inputs[0].get("vcodec") or "").lower()

        if "avc1" in vcodec or "h264" in vcodec:
            command.extend(["-c:v", "copy"])
        else:
            command.extend([
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-tune", "zerolatency",
                "-pix_fmt", "yuv420p"
            ])

        command.extend([
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            "-f", "mp4",
            "pipe:1"
        ])

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0
        )

        def generate():
            try:
                while True:
                    chunk = process.stdout.read(64 * 1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                if process.stdout:
                    process.stdout.close()
                if process.poll() is None:
                    process.kill()
                process.wait()

        return StreamingResponse(
            generate(),
            media_type="video/mp4",
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff"
            }
        )

    except HTTPException:
        raise
    except Exception as error:
        if process and process.poll() is None:
            process.kill()
        raise HTTPException(
            502, f"Streaming failed: {str(error)[:180]}"
        )


@app.post("/api/download")
def start_download(request: DownloadRequest):
    url = str(request.url)
    validate_url(url)

    if request.quality not in ALLOWED_QUALITIES:
        raise HTTPException(400, "Unsupported video quality.")

    job_id = str(uuid.uuid4())
    temp_dir = tempfile.mkdtemp(prefix="downly_")

    with jobs_lock:
        jobs[job_id] = {"status": "processing"}

    executor.submit(
        download_video_task,
        job_id,
        url,
        request.quality,
        temp_dir
    )

    return {
        "success": True,
        "job_id": job_id,
        "status": "processing"
    }



@app.get("/api/download/{job_id}")
def download_status(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)

    if not job:
        raise HTTPException(404, "Download job not found.")

    if job["status"] == "processing":
        return {
            "success": True,
            "status": "processing"
        }

    if job["status"] == "failed":
        raise HTTPException(
            500,
            job.get("error", "Download failed.")
        )

    file_path = job.get("file")

    if not file_path or not os.path.isfile(file_path):
        raise HTTPException(404, "Downloaded file is unavailable.")

    filename = os.path.basename(file_path)

    return FileResponse(
        file_path,
        media_type="application/octet-stream",
        filename=filename,
        background=BackgroundTask(
            clean_temp_directory,
            job["temp_dir"]
        )
    )



@app.get("/api/terabox/debug")
def terabox_debug(url: str):
    validate_url(url)
    if not terabox.is_terabox_url(url):
        raise HTTPException(400, "Not a Terabox link.")
    return terabox.debug(url)
