from __future__ import annotations

import re
import subprocess
import sys
from typing import Any, Callable, Optional

import yt_dlp

from src.models import FormatOption, VideoEntry, VideoInfo
from src.utils import (
    estimate_merged_size_bytes,
    ffmpeg_location_dir,
    is_allowed_video_url,
    vcodec_label,
)

ProgressFn = Callable[..., None]


def _height_label(h: int) -> str:
    if h >= 2160:
        return "4K"
    if h >= 1440:
        return "1440p"
    if h >= 1080:
        return "1080p"
    if h >= 720:
        return "720p"
    if h >= 480:
        return "480p"
    if h >= 360:
        return "360p"
    if h >= 240:
        return "240p"
    return "144p"


def _pick_best_audio(formats: list[dict]) -> Optional[dict]:
    audios = [
        f
        for f in formats
        if f.get("vcodec") in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    if not audios:
        return None
    audios.sort(
        key=lambda f: (
            f.get("abr") or 0,
            f.get("tbr") or 0,
        ),
        reverse=True,
    )
    return audios[0]


def _video_score(f: dict) -> tuple:
    vc = (f.get("vcodec") or "").lower()
    pref = 0
    if "avc1" in vc or "h264" in vc:
        pref = 3
    elif "vp9" in vc or "vp09" in vc:
        pref = 2
    elif "av01" in vc or "av1" in vc:
        pref = 1
    tbr = f.get("tbr") or f.get("abr") or 0
    fs = f.get("filesize") or f.get("filesize_approx") or 0
    return (pref, tbr, fs)


def build_format_options(formats: list[dict]) -> list[FormatOption]:
    if not formats:
        return []

    options: list[FormatOption] = []
    seen_merge: set[str] = set()

    progressive = [
        f
        for f in formats
        if f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    progressive_by_h: dict[int, dict] = {}
    for f in progressive:
        h = f.get("height")
        if h is None:
            continue
        cur = progressive_by_h.get(h)
        if cur is None or _video_score(f) > _video_score(cur):
            progressive_by_h[h] = f
    for h in sorted(progressive_by_h.keys(), reverse=True):
        f = progressive_by_h[h]
        fid = f.get("format_id")
        if not fid:
            continue
        vc = vcodec_label(f.get("vcodec") or "")
        label = f"{_height_label(h)} combined"
        if vc:
            label += f" ({vc})"
        est = f.get("filesize") or f.get("filesize_approx")
        options.append(
            FormatOption(
                label=label,
                format_spec=str(fid),
                is_audio_only=False,
                height=h,
                estimated_bytes=int(est) if est else None,
                codec_note=vc,
            )
        )

    video_only = [
        f
        for f in formats
        if f.get("vcodec") not in (None, "none")
        and f.get("acodec") in (None, "none")
    ]
    best_audio = _pick_best_audio(formats)
    heights = sorted(
        {f["height"] for f in video_only if f.get("height")},
        reverse=True,
    )

    for h in heights:
        candidates = [f for f in video_only if f.get("height") == h]
        candidates.sort(key=_video_score, reverse=True)
        for f in candidates[:3]:
            fid = f.get("format_id")
            if not fid or not best_audio:
                continue
            aid = best_audio.get("format_id")
            if not aid:
                continue
            spec = f"{fid}+{aid}/best"
            if spec in seen_merge:
                continue
            seen_merge.add(spec)
            vc = vcodec_label(f.get("vcodec") or "")
            ext = "MP4" if "avc1" in (f.get("vcodec") or "").lower() or "h264" in (f.get("vcodec") or "").lower() else "WebM"
            label = f"{_height_label(h)} {ext}"
            if vc:
                label += f" ({vc})"
            est = estimate_merged_size_bytes(f, best_audio)
            options.append(
                FormatOption(
                    label=label,
                    format_spec=spec,
                    is_audio_only=False,
                    height=h,
                    estimated_bytes=est,
                    codec_note=vc,
                )
            )

    if not options and best_audio:
        options.append(
            FormatOption(
                label="Audio only (best)",
                format_spec=str(best_audio.get("format_id")),
                is_audio_only=True,
                estimated_bytes=best_audio.get("filesize")
                or best_audio.get("filesize_approx"),
            )
        )

    for br in (320, 256, 192, 128):
        options.append(
            FormatOption(
                label=f"MP3 {br} kbps",
                format_spec="bestaudio/best",
                is_audio_only=True,
                mp3_bitrate_kbps=br,
            )
        )

    return options


def _entry_from_raw(e: dict[str, Any]) -> VideoEntry:
    vid = e.get("id") or e.get("video_id") or ""
    title = e.get("title") or "Unknown"
    url = e.get("url") or e.get("webpage_url") or ""
    if not url and vid:
        url = f"https://www.youtube.com/watch?v={vid}"
    duration = e.get("duration")
    thumbs = e.get("thumbnails") or []
    thumbnail = e.get("thumbnail")
    if not thumbnail and thumbs:
        thumbnail = thumbs[-1].get("url")
    channel = e.get("channel") or e.get("uploader")
    formats = list(e.get("formats") or [])
    return VideoEntry(
        video_id=str(vid),
        title=str(title),
        url=str(url),
        duration=int(duration) if duration is not None else None,
        thumbnail=thumbnail,
        channel=str(channel) if channel else None,
        formats=build_format_options(formats),
        raw_info=e,
    )


def _base_opts(extract_flat: bool) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": extract_flat,
        "noplaylist": False,
        "ignoreerrors": True,
    }
    loc = ffmpeg_location_dir()
    if loc:
        opts["ffmpeg_location"] = loc
    return opts


def _require_allowed_video_url(url: str) -> None:
    if not is_allowed_video_url(url):
        raise ValueError(
            "Only YouTube URLs (https://youtube.com, youtu.be, etc.) are allowed."
        )


def fetch_formats_for_url(url: str) -> list[FormatOption]:
    _require_allowed_video_url(url)
    opts = _base_opts(extract_flat=False)
    with yt_dlp.YoutubeDL(opts) as ydl:
        raw = ydl.extract_info(url, download=False)
    if not raw:
        return []
    return build_format_options(list(raw.get("formats") or []))


def fetch_video_info(url: str) -> VideoInfo:
    _require_allowed_video_url(url)
    opts_flat = _base_opts(extract_flat=True)
    with yt_dlp.YoutubeDL(opts_flat) as ydl:
        raw = ydl.extract_info(url, download=False)

    if raw is None:
        raise ValueError("No information returned for URL")

    if raw.get("_type") == "playlist":
        entries_raw = [x for x in (raw.get("entries") or []) if x]
        entries: list[VideoEntry] = []
        for e in entries_raw:
            vid = str(e.get("id") or e.get("video_id") or "")
            title = str(e.get("title") or "Unknown")
            u = e.get("url") or e.get("webpage_url")
            if not u and vid:
                u = f"https://www.youtube.com/watch?v={vid}"
            elif not u:
                u = url
            entries.append(
                VideoEntry(
                    video_id=vid,
                    title=title,
                    url=str(u),
                    duration=None,
                    thumbnail=e.get("thumbnail"),
                    channel=None,
                    formats=[],
                    raw_info=e,
                )
            )
        return VideoInfo(
            is_playlist=True,
            entries=entries,
            playlist_title=raw.get("title"),
        )

    if raw.get("formats"):
        return VideoInfo(is_playlist=False, entries=[_entry_from_raw(raw)])

    opts_full = _base_opts(extract_flat=False)
    with yt_dlp.YoutubeDL(opts_full) as ydl:
        raw = ydl.extract_info(url, download=False)
    if raw is None:
        raise ValueError("No information returned for URL")
    return VideoInfo(is_playlist=False, entries=[_entry_from_raw(raw)])


def update_yt_dlp() -> tuple[bool, str]:
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if r.returncode == 0:
            return True, "yt-dlp updated via pip."
        err = (r.stderr or r.stdout or "").strip() or f"exit {r.returncode}"
        return False, err
    except Exception as e:
        return False, str(e)


def download(
    url: str,
    format_option: FormatOption,
    output_path: str,
    progress_callback: ProgressFn,
    outtmpl: Optional[str] = None,
) -> Optional[str]:
    _require_allowed_video_url(url)
    finished_paths: list[str] = []

    def hook(d: dict[str, Any]) -> None:
        if d.get("status") == "downloading":
            progress_callback(
                downloaded=d.get("downloaded_bytes") or 0,
                total=d.get("total_bytes")
                or d.get("total_bytes_estimate")
                or 0,
                speed=d.get("speed") or 0,
                eta=d.get("eta"),
            )
        elif d.get("status") == "finished":
            fp = d.get("filename")
            if fp:
                finished_paths.append(str(fp))
            progress_callback(
                downloaded=d.get("total_bytes") or d.get("downloaded_bytes") or 0,
                total=d.get("total_bytes") or d.get("downloaded_bytes") or 0,
                speed=0,
                eta=0,
            )

    tmpl = outtmpl or "%(title)s [%(id)s].%(ext)s"
    out = {"outtmpl": __import__("os").path.join(output_path, tmpl)}

    opts: dict[str, Any] = {
        "format": format_option.format_spec,
        "progress_hooks": [hook],
        "restrictfilenames": False,
        "windowsfilenames": True,
        **out,
    }
    loc = ffmpeg_location_dir()
    if loc:
        opts["ffmpeg_location"] = loc

    if format_option.is_audio_only and format_option.mp3_bitrate_kbps:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(format_option.mp3_bitrate_kbps),
            }
        ]

    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])

    return finished_paths[-1] if finished_paths else None


def prepare_filename_preview(title: str, video_id: str, ext_guess: str = "mp4") -> str:
    safe = re.sub(r'[<>:"/\\|?*]', "_", title)[:180]
    return f"{safe} [{video_id}].{ext_guess}"
