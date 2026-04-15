from __future__ import annotations

import subprocess
from pathlib import Path

from src.utils import ffmpeg_executable


def mux_to_mp4(video_path: Path, audio_path: Path, output_path: Path) -> None:
    """Merge separate video and audio files using bundled FFmpeg (optional manual path)."""
    ff = ffmpeg_executable()
    if not ff.is_file():
        raise FileNotFoundError("ffmpeg.exe not found in assets/ffmpeg/")
    cmd = [
        str(ff),
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c",
        "copy",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def extract_mp3(
    input_path: Path,
    output_mp3: Path,
    bitrate_kbps: int = 320,
) -> None:
    ff = ffmpeg_executable()
    if not ff.is_file():
        raise FileNotFoundError("ffmpeg.exe not found in assets/ffmpeg/")
    cmd = [
        str(ff),
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-b:a",
        f"{bitrate_kbps}k",
        str(output_mp3),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
