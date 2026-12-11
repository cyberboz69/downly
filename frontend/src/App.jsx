import { useState } from "react";
import {
  ArrowRight, Download, Link2, Play, ShieldCheck,
  Zap, Globe2, Music2, CheckCircle2, Menu, X, Sparkles
} from "lucide-react";
import "./index.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const platforms = [
  { name: "YouTube", icon: Globe2 },
  { name: "Instagram", icon: Globe2 },
  { name: "Facebook", icon: Globe2 },
  { name: "TikTok", icon: Music2 },
  { name: "TeraBox", icon: Globe2 },
];

function detectPlatform(value) {
  const url = value.toLowerCase();

  if (url.includes("youtube.com") || url.includes("youtu.be")) return "YouTube";
  if (url.includes("instagram.com")) return "Instagram";
  if (url.includes("facebook.com") || url.includes("fb.watch")) return "Facebook";
  if (url.includes("tiktok.com")) return "TikTok";
  if (url.includes("terabox.com") || url.includes("1024terabox.com")) return "TeraBox";
  if (url.includes("twitter.com") || url.includes("x.com")) return "X";
  if (url.includes("reddit.com")) return "Reddit";
  if (url.includes("vimeo.com")) return "Vimeo";
  return "Unknown source";
}

function formatDuration(seconds) {
  if (!seconds) return "Unknown";
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export default function App() {
  const [url, setUrl] = useState("");
  const [platform, setPlatform] = useState("");
  const [message, setMessage] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [video, setVideo] = useState(null);
  const [quality, setQuality] = useState(480);
  const [isFetching, setIsFetching] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [streamUrl, setStreamUrl] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setMessage("");
    setVideo(null);
    setStreamUrl("");
    setIsStreaming(false);
    setPlatform("");

    let parsed;

    try {
      parsed = new URL(url.trim());

      if (!["http:", "https:"].includes(parsed.protocol)) {
        throw new Error("Invalid protocol");
      }
    } catch {
      setMessage("Please enter a valid video URL beginning with https://");
      return;
    }

    setPlatform(detectPlatform(parsed.hostname + parsed.pathname));
    setIsFetching(true);
    setMessage("Fetching video information...");

    try {
      const response = await fetch(`${API}/api/extract`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url.trim() }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not fetch this video.");
      }

      setVideo(data.video);

      const heights = [
        ...new Set(
          (data.video.formats || [])
            .map((item) => item.quality)
            .filter((height) => height && height > 0)
        ),
      ].sort((a, b) => a - b);

      const preferred = heights.filter((height) => height <= 480);
      setQuality(preferred.length ? preferred[preferred.length - 1] : heights[0] || 360);

      setMessage("Video information loaded successfully.");
    } catch (error) {
      setMessage(error.message || "Backend connection failed.");
    } finally {
      setIsFetching(false);
    }
  }

  async function handleDownload() {
    if (!video || !url.trim()) return;

    setIsDownloading(true);
    setMessage("Preparing your video...");

    try {
      const response = await fetch(`${API}/api/download`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: url.trim(),
          quality: Number(quality),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Download could not start.");
      }

      const jobId = data.job_id;
      if (!jobId) throw new Error("Download job ID missing.");

      setMessage("Downloading your video...");

      let completed = false;

      for (let attempt = 0; attempt < 300; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 2000));

        const statusResponse = await fetch(
          `${API}/api/download/${jobId}`
        );

        if (!statusResponse.ok) {
          const errorData = await statusResponse.json();
          throw new Error(errorData.detail || "Download failed.");
        }

        const contentType = statusResponse.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {
          const blob = await statusResponse.blob();
          const objectUrl = window.URL.createObjectURL(blob);
          const link = document.createElement("a");
          const disposition = statusResponse.headers.get("content-disposition") || "";

          let filename = "";
          const encodedName = disposition.match(/filename\\*=UTF-8''([^;]+)/i);
          const plainName = disposition.match(/filename="?([^";]+)"?/i);

          try {
            filename = encodedName
              ? decodeURIComponent(encodedName[1].trim())
              : plainName
                ? plainName[1].trim()
                : "";
          } catch {
            filename = "";
          }

          if (!filename) {
            filename = `${(video.title || "downly-video").replace(/[\\/:*?"<>|]/g, "_")}.mp4`;
          }

          link.href = objectUrl;
          link.download = filename;
          link.style.display = "none";
          document.body.appendChild(link);
          link.click();
          link.remove();

          window.setTimeout(() => {
            window.URL.revokeObjectURL(objectUrl);
          }, 60000);
          completed = true;
          break;
        }

        const statusData = await statusResponse.json();

        if (statusData.status === "failed") {
          throw new Error(statusData.error || "Download failed.");
        }
      }

      if (!completed) {
        throw new Error("Download is taking too long. Please try again.");
      }

      setMessage("Your video download is ready.");
    } catch (error) {
      setMessage(error.message || "Could not download this video.");
    } finally {
      setIsDownloading(false);
    }
  }

  const availableQualities = video
    ? [...new Set(
        (video.formats || [])
          .map((item) => item.quality)
          .filter((height) => height && height > 0)
      )].sort((a, b) => a - b)
    : [];

  return (
    <div className="app-shell">
      <header className="navbar">
        <a className="brand" href="#">
          <span className="brand-icon"><Download size={21} /></span>
          <span>downly<span className="brand-dot">.</span></span>
        </a>

        <nav className={menuOpen ? "nav-links open" : "nav-links"}>
          <a href="#home" onClick={() => setMenuOpen(false)}>Home</a>
          <a href="#features" onClick={() => setMenuOpen(false)}>Features</a>
          <a href="#platforms" onClick={() => setMenuOpen(false)}>Platforms</a>
        </nav>

        <div className="nav-right">
          <span className="status"><span /> All systems ready</span>
          <button
            className="mobile-menu"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle menu"
          >
            {menuOpen ? <X /> : <Menu />}
          </button>
        </div>
      </header>

      <main>
        <section className="hero" id="home">
          <div className="hero-glow" />
          <div className="eyebrow">
            <Sparkles size={14} />
            YOUR ALL-IN-ONE MEDIA TOOL
          </div>

          <h1>
            Your videos.<br />
            <span>Without limits.</span>
          </h1>

          <p className="hero-description">
            Paste a link, preview your media, and choose how you want
            to enjoy it. Simple, fast and convenient.
          </p>

          <form className="url-card" onSubmit={handleSubmit}>
            <label htmlFor="video-url">VIDEO URL</label>
            <div className="url-input-wrap">
              <Link2 size={20} />
              <input
                id="video-url"
                type="url"
                placeholder="Paste your video link here..."
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                  setMessage("");
                  setPlatform("");
                  setVideo(null);
                }}
                required
              />
              {url && (
                <button
                  type="button"
                  className="clear-btn"
                  onClick={() => {
                    setUrl("");
                    setMessage("");
                    setPlatform("");
                    setVideo(null);
                  }}
                >
                  Clear
                </button>
              )}
            </div>

            <button className="fetch-btn" type="submit" disabled={isFetching}>
              {isFetching ? "Fetching..." : "Fetch video"}
              <ArrowRight size={18} />
            </button>

            {message && (
              <div className="feedback" role="status">
                {video && <CheckCircle2 size={17} />}
                {message}
              </div>
            )}

            {video && (
              <div className="video-result">
                {video.thumbnail && (
                  <img
                    className="video-thumbnail"
                    src={video.thumbnail}
                    alt="Video thumbnail"
                  />
                )}

                <div className="video-details">
                  <h3>{video.title || "Untitled video"}</h3>
                  <p>{video.uploader || "Unknown uploader"}</p>
                  <p>Duration: {formatDuration(video.duration)}</p>
                  <p>Source: {video.extractor || platform}</p>
                </div>

                <div className="stream-player">
                  <h3>Watch Online</h3>
                  <video
                    controls
                    playsInline
                    preload="none"
                    style={{width:"100%",borderRadius:"14px",background:"#000"}}
                    src={streamUrl || undefined}
                  />
                  <button
                    type="button"
                    className="download-action"
                    disabled={isStreaming}
                    onClick={() => {
                      setIsStreaming(true);
                      setStreamUrl(
                        `${API}/api/stream?url=${encodeURIComponent(url.trim())}&quality=${quality}`
                      );
                      setMessage("Streaming source loaded.");
                    }}
                  >
                    <Play size={18}/>
                    {isStreaming ? "Streaming ready" : "Play Online"}
                  </button>
                </div>

                <div className="quality-control">
                  <div className="quality-heading">
                    <label>VIDEO QUALITY</label>
                    <span>{availableQualities.length ? "AVAILABLE RESOLUTIONS" : "STANDARD QUALITY"}</span>
                  </div>
                  <div className="quality-options">
                    {(availableQualities.length ? availableQualities : [480]).map((height) => (
                      <button
                        key={height}
                        type="button"
                        className={`quality-option ${quality === height ? "active" : ""}`}
                        aria-pressed={quality === height}
                        onClick={() => setQuality(height)}
                      >
                        <span className="quality-resolution">{height}p</span>
                        <span className="quality-description">
                          {height >= 1080 ? "Full HD+" : height >= 720 ? "HD" : height >= 480 ? "SD" : "Basic"}
                        </span>
                      </button>
                    ))}
                  </div>
                  {!availableQualities.length && (
                    <p className="quality-note">Resolution details unavailable. Standard quality selected.</p>
                  )}
                </div>

                <button
                  type="button"
                  className="download-action"
                  onClick={handleDownload}
                  disabled={isDownloading}
                >
                  <Download size={18} />
                  {isDownloading ? "Preparing download..." : `Download ${quality}p`}
                </button>
              </div>
            )}

            <div className="url-footnote">
              <ShieldCheck size={15} />
              Only process media you are authorized to access and save.
            </div>
          </form>

          <div className="supported">
            <span>POPULAR SOURCES</span>
            <div className="platform-list">
              {platforms.map(({ name, icon: Icon }) => (
                <div className="platform-chip" key={name}>
                  <Icon size={16} /> {name}
                </div>
              ))}
              <div className="platform-chip more-chip">+ More</div>
            </div>
          </div>
        </section>

        <section className="features-section" id="features">
          <div className="section-heading">
            <span className="section-kicker">BUILT FOR SIMPLICITY</span>
            <h2>Everything you need.<br />Nothing you don't.</h2>
            <p>A clean experience from link to playback.</p>
          </div>

          <div className="feature-grid">
            <article className="feature-card">
              <div className="feature-icon red"><Play /></div>
              <h3>Stream online</h3>
              <p>Watch supported videos directly in your browser without saving them first.</p>
              <span className="feature-tag">IN-BROWSER PLAYER</span>
            </article>

            <article className="feature-card">
              <div className="feature-icon"><Download /></div>
              <h3>Download your way</h3>
              <p>Choose available video quality and formats for supported media.</p>
              <span className="feature-tag">FLEXIBLE FORMATS</span>
            </article>

            <article className="feature-card">
              <div className="feature-icon"><Zap /></div>
              <h3>Simple workflow</h3>
              <p>One input, clear results and straightforward controls.</p>
              <span className="feature-tag">LESS FRICTION</span>
            </article>
          </div>
        </section>

        <section className="platform-section" id="platforms">
          <div>
            <span className="section-kicker">ONE PLACE, MANY SOURCES</span>
            <h2>Made for the way<br />you browse.</h2>
            <p>
              We'll add source-specific support progressively.
              Availability depends on each platform's access rules.
            </p>
          </div>
          <div className="platform-panel">
            {["YouTube", "Instagram", "TikTok", "Facebook", "TeraBox", "X / Twitter", "Reddit", "Vimeo", "Direct video links"].map((name) => (
              <div className="platform-row" key={name}>
                <Globe2 size={17} />
                <span>{name}</span>
                <span className="planned">PLANNED</span>
              </div>
            ))}
          </div>
        </section>

        <section className="bottom-banner">
          <div className="banner-icon"><Download size={25} /></div>
          <div>
            <h2>One link. Your choice.</h2>
            <p>Stream or download supported media in one place.</p>
          </div>
          <a href="#home" className="banner-link">Try Downly <ArrowRight size={17} /></a>
        </section>
      </main>

      <footer className="footer">
        <a className="brand" href="#">
          <span className="brand-icon"><Download size={18} /></span>
          <span>downly<span className="brand-dot">.</span></span>
        </a>
        <p>Built for a simpler media experience.</p>
        <span>© 2026 Downly</span>
      </footer>
    </div>
  );
}
