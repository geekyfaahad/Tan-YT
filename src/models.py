from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class FormatOption:
    label: str
    format_spec: str
    is_audio_only: bool
    height: Optional[int] = None
    mp3_bitrate_kbps: Optional[int] = None
    estimated_bytes: Optional[int] = None
    codec_note: str = ""


@dataclass
class VideoEntry:
    video_id: str
    title: str
    url: str
    duration: Optional[int]
    thumbnail: Optional[str]
    channel: Optional[str]
    formats: list[FormatOption] = field(default_factory=list)
    raw_info: Optional[dict[str, Any]] = None


@dataclass
class VideoInfo:
    is_playlist: bool
    entries: list[VideoEntry]
    playlist_title: Optional[str] = None


ProgressCallback = Callable[..., None]


@dataclass
class DownloadTask:
    task_id: str
    url: str
    title: str
    format_spec: str
    format_label: str
    output_dir: str
    is_audio_only: bool
    mp3_bitrate_kbps: Optional[int] = None
    status: str = "queued"
    error_message: Optional[str] = None
    downloaded_bytes: int = 0
    total_bytes: int = 0
    speed: float = 0.0
    eta_seconds: Optional[float] = None
    progress: float = 0.0
    output_file: Optional[str] = None
