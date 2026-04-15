# YouTube Downloader (Windows)

Desktop app: **Python 3.12+**, **CustomTkinter**, **yt-dlp**, bundled **FFmpeg** (you supply the binary), optional **PyInstaller** one-file build.

## Setup

1. Install [Python 3.12+](https://www.python.org/downloads/windows/).
2. Create a venv and install dependencies:

```powershell
cd "e:\Personal\download manager"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. **FFmpeg**: download a Windows build (e.g. from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) “ffmpeg-release-essentials.zip”), extract `ffmpeg.exe`, and place it at:

`assets\ffmpeg\ffmpeg.exe`

4. **Icon (optional)**: add `assets\icon.ico` for the window/taskbar/tray.

## Run

```powershell
python main.py
```

Settings and SQLite history are stored under `%APPDATA%\YouTubeDownloader\`.

## Build single .exe (PyInstaller)

```powershell
pip install pyinstaller
pyinstaller build\build.spec
```

Output: `dist\YouTubeDownloader.exe`

## Tests

```powershell
pip install pytest
pytest tests\ -q
```

## Notes

- Respect YouTube’s Terms of Service and copyright when downloading.
- PyInstaller executables may trigger antivirus heuristics; code signing reduces false positives.
