from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse


def resource_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def ffmpeg_executable() -> Path:
    base = resource_base_dir()
    candidates = [
        base / "assets" / "ffmpeg" / "ffmpeg.exe",
        base / "ffmpeg" / "ffmpeg.exe",
    ]
    for p in candidates:
        if p.is_file():
            return p.resolve()
    return Path("ffmpeg.exe")


def ffmpeg_location_dir() -> str:
    exe = ffmpeg_executable()
    if exe.is_file():
        return str(exe.parent)
    return ""


_ILLEGAL_WIN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str, max_len: int = 180) -> str:
    name = _ILLEGAL_WIN.sub("_", name)
    name = name.strip(" .")
    if not name:
        name = "video"
    if len(name) > max_len:
        name = name[: max_len - 3] + "..."
    return name


def format_bytes(n: float) -> str:
    if n <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    i = 0
    while n >= 1024 and i < len(units) - 1:
        n /= 1024.0
        i += 1
    return f"{n:.1f} {units[i]}"


def is_allowed_video_url(url: str) -> bool:
    """Restrict yt-dlp to YouTube http(s) URLs (mitigates file:// and generic SSRF)."""
    u = (url or "").strip()
    if not u:
        return False
    p = urlparse(u)
    if p.scheme not in ("http", "https"):
        return False
    host = (p.hostname or "").lower()
    if not host:
        return False
    if host == "youtu.be":
        return True
    if host.endswith("youtube.com") or host.endswith("youtube-nocookie.com"):
        return True
    return False


def is_allowed_thumbnail_url(url: str) -> bool:
    """Only fetch thumbnails from known YouTube/Google image hosts."""
    u = (url or "").strip()
    if not u or not u.startswith(("http://", "https://")):
        return False
    host = (urlparse(u).hostname or "").lower()
    return bool(
        host.endswith("ytimg.com")
        or host.endswith("ggpht.com")
        or host.endswith("googleusercontent.com")
        or host.endswith("youtube.com")
    )


def format_duration(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "—"
    s = int(seconds)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_eta(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "—"
    return format_duration(seconds)


def vcodec_label(vcodec: str) -> str:
    if not vcodec or vcodec == "none":
        return ""
    c = vcodec.lower()
    if "av01" in c or "av1" in c:
        return "AV1"
    if "vp9" in c or "vp09" in c:
        return "VP9"
    if "avc1" in c or "h264" in c:
        return "H.264"
    if "vp8" in c:
        return "VP8"
    return vcodec.split(".")[0][:12]


def estimate_merged_size_bytes(
    video_fmt: dict, audio_fmt: dict | None
) -> int | None:
    vs = video_fmt.get("filesize") or video_fmt.get("filesize_approx")
    if audio_fmt:
        a = audio_fmt.get("filesize") or audio_fmt.get("filesize_approx")
        if vs and a:
            return int(vs) + int(a)
        return int(vs) if vs else (int(a) if a else None)
    return int(vs) if vs else None
