"""Terabox support for Downly."""
import json
import os
import re
import subprocess
import time
import uuid
from urllib.parse import urlsplit, parse_qs, urlencode

import requests
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

APP_ID = "250528"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

TERABOX_DOMAINS = (
    "terabox.com", "1024terabox.com", "teraboxapp.com", "terabox.app",
    "teraboxlink.com", "teraboxshare.com", "freeterabox.com",
    "1024tera.com", "4funbox.com", "mirrobox.com", "nephobox.com",
    "momerybox.com", "tibibox.com", "terasharelink.com",
    "terafileshare.com",
)

VIDEO_EXT = (
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".flv", ".ts",
    ".wmv", ".3gp",
)

COMMON = {"app_id": APP_ID, "web": "1", "channel": "dubox", "clienttype": "0"}
STREAM_QUALITIES = {360: 360, 480: 480, 720: 720, 1080: 1080}


class TeraboxError(Exception):
    pass


def is_terabox_url(url):
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in TERABOX_DOMAINS)


def get_cookie():
    raw = os.environ.get("TERABOX_COOKIE", "").strip()
    if not raw:
        path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "terabox_cookie.txt")
        )
        if os.path.isfile(path):
            raw = open(path, encoding="utf-8").read().strip()
    if raw and "=" not in raw:
        raw = "ndus=" + raw
    return raw


def _session():
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept-Language": "en-US,en;q=0.9",
    })
    for part in get_cookie().split(";"):
        if "=" in part:
            k, v = part.strip().split("=", 1)
            s.cookies.set(k, v)
    return s


def _cookie_header(s):
    return "; ".join(f"{c.name}={c.value}" for c in s.cookies)


def _ff_headers(s, referer):
    h = f"User-Agent: {UA}\r\nReferer: {referer}\r\n"
    ck = _cookie_header(s)
    if ck:
        h += f"Cookie: {ck}\r\n"
    return h


def _parse_surl(url):
    p = urlsplit(url)
    m = re.search(r"/s/([\w-]+)", p.path)
    if m:
        return m.group(1)
    q = parse_qs(p.query).get("surl")
    if q:
        return "1" + q[0]
    return None


def _js_token(html):
    for pat in (
        r"fn%28%22([0-9A-Fa-f]+)%22%29",
        r'fn\("([0-9A-Fa-f]+)"\)',
        r'jsToken["\']?\s*[:=]\s*["\']([0-9A-Fa-f]+)["\']',
    ):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    return ""


def _logid():
    return uuid.uuid4().hex.upper()


def _api(s, host, path, params, referer):
    r = s.get(
        f"https://{host}{path}",
        params=params,
        headers={"Referer": referer, "Accept": "application/json, text/plain, */*"},
        timeout=20,
    )
    try:
        return r.json()
    except ValueError:
        raise TeraboxError(f"{path}: non-JSON reply (HTTP {r.status_code})")


def _is_video(f):
    name = (f.get("server_filename") or "").lower()
    return str(f.get("category")) == "1" or name.endswith(VIDEO_EXT)


def _find_video(s, host, files, ctx, depth=0):
    for f in files:
        if not int(f.get("isdir") or 0) and _is_video(f):
            return f
    if depth >= 2:
        return None
    for f in files:
        if int(f.get("isdir") or 0):
            sub = _api(
                s, host, "/share/list",
                {**COMMON, "jsToken": ctx["js"], "dp-logid": _logid(),
                 "page": "1", "num": "100", "by": "name", "order": "asc",
                 "site_referer": "", "shorturl": ctx["shorturl"],
                 "dir": f.get("path"), "shareid": ctx["shareid"], "uk": ctx["uk"]},
                ctx["referer"],
            )
            found = _find_video(s, host, sub.get("list") or [], ctx, depth + 1)
            if found:
                return found
    return None


def resolve(url):
    """Return dict with file info + dlink (may be None) and the session."""
    s = _session()
    r = s.get(url, timeout=20, allow_redirects=True)
    final = r.url
    host = urlsplit(final).netloc
    shorturl = _parse_surl(final) or _parse_surl(url)
    if not shorturl:
        raise TeraboxError("Could not read the share id from this Terabox link.")

    js = _js_token(r.text)
    info = _api(
        s, host, "/api/shorturlinfo",
        {**COMMON, "shorturl": shorturl, "root": "1"}, final,
    )
    if info.get("errno") not in (0, None):
        raise TeraboxError(
            f"Terabox rejected the link (errno {info.get('errno')}). "
            "The link may be expired, private or password protected."
        )

    ctx = {
        "js": js, "shorturl": shorturl, "referer": final,
        "shareid": info.get("shareid"), "uk": info.get("uk"),
    }
    sign, ts = info.get("sign"), info.get("timestamp")
    files = info.get("list") or []

    if not files:
        lst = _api(
            s, host, "/share/list",
            {**COMMON, "jsToken": js, "dp-logid": _logid(), "page": "1",
             "num": "100", "by": "name", "order": "asc", "site_referer": "",
             "shorturl": shorturl, "root": "1"},
            final,
        )
        files = lst.get("list") or []

    video = _find_video(s, host, files, ctx)
    if not video:
        raise TeraboxError("No video file found inside this Terabox link.")

    dlink, dlink_error = video.get("dlink"), None

    if not dlink:
        try:
            params = {
                **COMMON,
                "jsToken": js,
                "dp-logid": _logid(),
                "shareid": ctx["shareid"],
                "sign": sign,
                "timestamp": ts,
            }

            payload = {
                "product": "share",
                "nozip": "0",
                "fid_list": json.dumps([int(video["fs_id"])]),
                "uk": ctx["uk"],
                "primaryid": ctx["shareid"],
            }

            response = s.post(
                f"https://{host}/share/download",
                params=params,
                data=payload,
                headers={
                    "Referer": final,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json, text/plain, */*",
                },
                timeout=30,
            )

            d = response.json()

            if d.get("errno") in (0, "0"):
                dlink = d.get("dlink")
            else:
                dlink_error = (
                    f"HTTP {response.status_code}; "
                    f"errno {d.get('errno')}; "
                    f"response={json.dumps(d, ensure_ascii=False)[:500]}"
                )

        except Exception as e:
            dlink_error = f"{type(e).__name__}: {str(e)[:120]}"


    thumbs = video.get("thumbs") or {}
    return {
        "session": s, "host": host, "referer": final,
        "title": os.path.splitext(video.get("server_filename") or "Terabox video")[0],
        "filename": video.get("server_filename") or "terabox_video.mp4",
        "size": int(video.get("size") or 0),
        "thumbnail": thumbs.get("url3") or thumbs.get("url2") or thumbs.get("url1"),
        "fs_id": video.get("fs_id"), "shareid": ctx["shareid"], "uk": ctx["uk"],
        "sign": sign, "timestamp": ts, "js": js,
        "dlink": dlink, "dlink_error": dlink_error,
    }


def streaming_url(res, quality):
    q = STREAM_QUALITIES.get(quality, 480)
    params = {
        **COMMON, "uk": res["uk"], "fid": res["fs_id"], "sign": res["sign"],
        "timestamp": res["timestamp"], "shareid": res["shareid"],
        "type": f"M3U8_AUTO_{q}", "jsToken": res["js"], "dp-logid": _logid(),
    }
    return f"https://{res['host']}/share/streaming?" + urlencode(params)


def extract(url):
    try:
        res = resolve(url)
    except TeraboxError as e:
        raise HTTPException(400, str(e))
    except requests.RequestException as e:
        raise HTTPException(502, f"Could not reach Terabox: {str(e)[:150]}")
    return {
        "success": True,
        "video": {
            "title": res["title"],
            "thumbnail": res["thumbnail"],
            "duration": None,
            "uploader": "Terabox",
            "extractor": "Terabox",
            "formats": [
                {"quality": q, "format_id": f"terabox-{q}", "ext": "mp4",
                 "filesize": None, "has_audio": True}
                for q in (360, 480, 720, 1080)
            ],
        },
    }


def _safe_name(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name)[:150] or "terabox_video.mp4"


def _probe_codec(src, headers):
    cmd = ["ffprobe", "-v", "error", "-headers", headers,
           "-allowed_extensions", "ALL",
           "-allowed_segment_extensions", "ALL",
           "-extension_picky", "0",
           "-select_streams", "v:0", "-show_entries", "stream=codec_name",
           "-of", "csv=p=0", src]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    except Exception:
        return None
    codec = out.stdout.strip().split("\n")[0].strip()
    return codec or None


def stream_response(url, quality):
    try:
        res = resolve(url)
    except TeraboxError as e:
        raise HTTPException(400, str(e))
    except requests.RequestException as e:
        raise HTTPException(502, f"Could not reach Terabox: {str(e)[:150]}")

    headers = _ff_headers(res["session"], res["referer"])
    sources = []
    if res["dlink"]:
        sources.append(res["dlink"])
    sources.append(streaming_url(res, quality))

    src, codec = None, None
    for candidate in sources:
        codec = _probe_codec(candidate, headers)
        if codec:
            src = candidate
            break

    if not src:
        hint = "" if get_cookie() else " Add your Terabox cookie (terabox_cookie.txt)."
        raise HTTPException(502, "Terabox did not give a playable stream." + hint)

    command = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-headers", headers, "-allowed_extensions", "ALL",
           "-allowed_segment_extensions", "ALL",
           "-extension_picky", "0",
        "-i", src, "-map", "0:v:0", "-map", "0:a:0?",
        "-c:a", "aac", "-b:a", "128k",
    ]
    if codec == "h264":
        command += ["-c:v", "copy"]
    else:
        command += ["-c:v", "libx264", "-preset", "ultrafast",
                    "-tune", "zerolatency", "-pix_fmt", "yuv420p"]
    command += ["-movflags", "frag_keyframe+empty_moov+default_base_moof",
                "-f", "mp4", "pipe:1"]

    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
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
        generate(), media_type="video/mp4",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


def download(url, quality, temp_dir):
    """Download to temp_dir, return file path. Raises RuntimeError."""
    try:
        res = resolve(url)
    except (TeraboxError, requests.RequestException) as e:
        raise RuntimeError(str(e))

    s = res["session"]
    out = os.path.join(temp_dir, _safe_name(res["filename"]))
    errors = []

    if res["dlink"]:
        try:
            with s.get(
                res["dlink"], stream=True, timeout=30, allow_redirects=True,
                headers={"Referer": res["referer"]},
            ) as r:
                ctype = r.headers.get("Content-Type", "")
                if r.status_code != 200 or "json" in ctype or "html" in ctype:
                    raise RuntimeError(f"dlink HTTP {r.status_code} {ctype}")
                with open(out, "wb") as f:
                    for chunk in r.iter_content(256 * 1024):
                        if chunk:
                            f.write(chunk)
            if os.path.getsize(out) > 0:
                return out
        except Exception as e:
            errors.append(str(e)[:100])

    m3u8 = streaming_url(res, quality)
    mp4 = os.path.splitext(out)[0] + ".mp4"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-headers", _ff_headers(s, res["referer"]),
           "-allowed_extensions", "ALL",
           "-allowed_segment_extensions", "ALL",
           "-extension_picky", "0",
           "-protocol_whitelist", "file,http,https,tcp,tls,crypto",
           "-i", m3u8, "-c", "copy", "-bsf:a", "aac_adtstoasc", mp4]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if p.returncode == 0 and os.path.isfile(mp4) and os.path.getsize(mp4) > 0:
        return mp4
    errors.append((p.stderr or "ffmpeg failed")[:2000])

    raise RuntimeError("Terabox download failed: " + " | ".join(errors))


def debug(url):
    """Step-by-step diagnostics (no secrets returned)."""
    out = {"cookie_set": bool(get_cookie())}
    try:
        res = resolve(url)
        out["host"] = res["host"]
        out["title"] = res["title"]
        out["size"] = res["size"]
        out["has_jstoken"] = bool(res["js"])
        out["has_dlink"] = bool(res["dlink"])
        out["dlink_error"] = res["dlink_error"]
        headers = _ff_headers(res["session"], res["referer"])
        if res["dlink"]:
            out["dlink_codec"] = _probe_codec(res["dlink"], headers)
        out["m3u8_codec"] = _probe_codec(streaming_url(res, 480), headers)
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    return out
