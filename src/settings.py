from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class AppSettings:
    output_dir: str = ""
    max_concurrent: int = 2
    default_quality: str = "1080p"
    theme: str = "dark"
    minimize_to_tray: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> AppSettings:
        raw_mc = d.get("max_concurrent", 2)
        try:
            max_concurrent = int(raw_mc)
        except (TypeError, ValueError):
            max_concurrent = 2
        max_concurrent = max(1, min(8, max_concurrent))
        return cls(
            output_dir=str(d.get("output_dir", "")),
            max_concurrent=max_concurrent,
            default_quality=str(d.get("default_quality", "1080p")),
            theme=str(d.get("theme", "dark")),
            minimize_to_tray=bool(d.get("minimize_to_tray", True)),
        )


def settings_dir() -> Path:
    base = os.environ.get("APPDATA", str(Path.home()))
    p = Path(base) / "YouTubeDownloader"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_path() -> Path:
    return settings_dir() / "settings.json"


def default_downloads_dir() -> str:
    return str(Path.home() / "Downloads")


def load_settings() -> AppSettings:
    path = settings_path()
    if not path.is_file():
        s = AppSettings(output_dir=default_downloads_dir())
        save_settings(s)
        return s
    try:
        with open(path, encoding="utf-8") as f:
            return AppSettings.from_dict(json.load(f))
    except (json.JSONDecodeError, OSError, ValueError, TypeError):
        return AppSettings(output_dir=default_downloads_dir())


def save_settings(settings: AppSettings) -> None:
    path = settings_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings.to_dict(), f, indent=2)
