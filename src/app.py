from __future__ import annotations

import logging
import os
import threading
import uuid
from io import BytesIO
from pathlib import Path

import customtkinter as ctk
import requests
from PIL import Image

from src import history
from src.downloader import fetch_formats_for_url, fetch_video_info
from src.models import DownloadTask, FormatOption, VideoEntry, VideoInfo
from src.queue_manager import QueueManager
from src.settings import AppSettings, load_settings, save_settings
from src.ui.format_picker import FormatPickerFrame
from src.ui.history_view import HistoryViewFrame
from src.ui.queue_view import QueueViewFrame
from src.ui.settings_view import SettingsViewFrame
from src.ui.url_input import UrlInputFrame
from src.utils import (
    format_duration,
    is_allowed_thumbnail_url,
    is_allowed_video_url,
    resource_base_dir,
)

logger = logging.getLogger(__name__)

try:
    import pystray
    from pystray import MenuItem as item

    _HAS_PYSTRAY = True
except ImportError:
    _HAS_PYSTRAY = False

try:
    from win10toast import ToastNotifier

    _toaster = ToastNotifier()
    _HAS_TOAST = True
except Exception:
    _HAS_TOAST = False
    _toaster = None


class YouTubeDownloaderApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.settings = load_settings()
        ctk.set_appearance_mode(self.settings.theme)
        history.init_db()

        self.title("YouTube Downloader")
        self.geometry("1000x760")
        self.minsize(880, 640)

        self._video_info: VideoInfo | None = None
        self._playlist_vars: list[tuple[VideoEntry, ctk.BooleanVar]] = []
        self._tray_icon: object | None = None
        self._tray_thread: threading.Thread | None = None
        self._tray_started = False
        self._history_logged: set[str] = set()
        self._current_display_entry: VideoEntry | None = None
        self._format_load_seq = 0
        self._thumb_load_seq = 0

        self.queue_mgr = QueueManager(self.settings.max_concurrent)
        self.queue_mgr.set_on_task_update(self._queue_ui_dispatch)

        self._build_ui()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Unmap>", self._on_unmap)

        self.after(150, self._poll_queue)

    def _queue_ui_dispatch(self, task: DownloadTask) -> None:
        self.after(0, lambda t=task: self._on_task_update(t))

    def _build_ui(self) -> None:
        self.tab = ctk.CTkTabview(self)
        self.tab.pack(fill="both", expand=True, padx=12, pady=12)

        self.tab.add("Download")
        self.tab.add("Active downloads")
        self.tab.add("History")
        self.tab.add("Settings")

        dl = self.tab.tab("Download")
        dl.grid_columnconfigure(0, weight=1)

        self.url_frame = UrlInputFrame(dl, on_fetch_clicked=self._on_fetch)
        self.url_frame.grid(row=0, column=0, sticky="ew")

        self.preview = ctk.CTkFrame(dl)
        self.preview.grid(row=1, column=0, sticky="ew", pady=8)
        self.preview.grid_columnconfigure(1, weight=1)

        self.thumb_lbl = ctk.CTkLabel(self.preview, text="")
        self.thumb_lbl.grid(row=0, column=0, rowspan=4, padx=8, pady=8)

        self.meta_title = ctk.CTkLabel(
            self.preview, text="", anchor="w", justify="left", font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold")
        )
        self.meta_title.grid(row=0, column=1, sticky="ew", padx=8)
        self.meta_sub = ctk.CTkLabel(
            self.preview, text="", anchor="w", justify="left", font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.meta_sub.grid(row=1, column=1, sticky="ew", padx=8)
        self.meta_pl = ctk.CTkLabel(
            self.preview, text="", anchor="w", justify="left", font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.meta_pl.grid(row=2, column=1, sticky="ew", padx=8)

        self.playlist_frame = ctk.CTkScrollableFrame(self.preview, height=120)
        self.playlist_frame.grid(row=3, column=1, sticky="ew", padx=8, pady=4)
        self.playlist_frame.grid_remove()

        self.pick_row = ctk.CTkFrame(dl, fg_color="transparent")
        self.pick_row.grid(row=2, column=0, sticky="ew")
        self.pick_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.pick_row, text="Playlist: load formats from").grid(
            row=0, column=0, sticky="w"
        )
        self.playlist_combo = ctk.CTkComboBox(
            self.pick_row,
            values=[],
            width=400,
            command=self._on_playlist_combo,
        )
        self.playlist_combo.grid(row=0, column=1, sticky="w", padx=8)
        self.playlist_combo.grid_remove()

        self.sel_row = ctk.CTkFrame(dl, fg_color="transparent")
        self.sel_row.grid(row=3, column=0, sticky="ew", pady=4)
        ctk.CTkButton(
            self.sel_row, text="Select all", width=100,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2", command=self._select_all_pl
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            self.sel_row, text="Select none", width=100,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2", command=self._select_none_pl
        ).pack(side="left", padx=4)

        ctk.CTkLabel(dl, text="Format", anchor="w").grid(
            row=4, column=0, sticky="w", pady=(8, 0)
        )
        self.format_picker = FormatPickerFrame(dl)
        self.format_picker.grid(row=5, column=0, sticky="ew", pady=4)

        btn_row = ctk.CTkFrame(dl, fg_color="transparent")
        btn_row.grid(row=6, column=0, pady=12)
        ctk.CTkButton(
            btn_row, text="Add to queue", width=160, height=40,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            cursor="hand2", command=self._enqueue_download
        ).pack(side="left", padx=8)

        act = self.tab.tab("Active downloads")
        act.grid_columnconfigure(0, weight=1)
        self.queue_view = QueueViewFrame(act)
        self.queue_view.pack(fill="both", expand=True, padx=4, pady=8)

        hist_tab = self.tab.tab("History")
        hist_tab.grid_columnconfigure(0, weight=1)
        hist_tab.grid_rowconfigure(0, weight=1)
        self.history_view = HistoryViewFrame(hist_tab)
        self.history_view.grid(row=0, column=0, sticky="nsew")

        st = self.tab.tab("Settings")
        self.settings_view = SettingsViewFrame(st, self.settings, on_save=self._on_settings_save)
        self.settings_view.pack(fill="both", expand=True, padx=8, pady=8)

    def _on_settings_save(self, s: AppSettings) -> None:
        self.settings = s
        save_settings(s)
        ctk.set_appearance_mode(s.theme)
        self.queue_mgr.set_max_workers(s.max_concurrent)
        self.queue_mgr.restart_executor()
        import tkinter.messagebox as mb

        mb.showinfo("Settings", "Settings saved.")

    def _on_fetch(self, url: str) -> None:
        if not url:
            return
        if not is_allowed_video_url(url):
            self.meta_title.configure(text="Error")
            self.meta_sub.configure(
                text="Only YouTube URLs (https://youtube.com, youtu.be, …) are allowed."
            )
            self._video_info = None
            self.format_picker.set_formats([])
            return
        self.url_frame.set_busy(True)
        self.meta_title.configure(text="Fetching…")

        def work() -> None:
            try:
                info = fetch_video_info(url)
                self.after(0, lambda i=info: self._on_fetch_done(i, None))
            except Exception as e:
                self.after(0, lambda err=e: self._on_fetch_done(None, err))

        threading.Thread(target=work, daemon=True).start()

    def _on_fetch_done(self, info: VideoInfo | None, err: Exception | None) -> None:
        self.url_frame.set_busy(False)
        if err:
            self.meta_title.configure(text="Error")
            self.meta_sub.configure(text=str(err))
            self._video_info = None
            self.format_picker.set_formats([])
            return
        assert info is not None
        self._video_info = info
        if info.is_playlist:
            self.pick_row.grid()
            self.sel_row.grid()
            self.meta_pl.configure(
                text=f"Playlist: {info.playlist_title or '—'} ({len(info.entries)} videos)"
            )
            pl_labels = [
                f"{i + 1:03d} · {e.title[:72]}" for i, e in enumerate(info.entries)
            ]
            self.playlist_combo.configure(values=pl_labels)
            if pl_labels:
                self.playlist_combo.set(pl_labels[0])
            self.playlist_combo.grid()
            self._build_playlist_checks(info.entries)
            self.playlist_frame.grid()
            u = info.entries[0].url if info.entries else ""
            if u:
                self._load_formats_async(u)
        else:
            self.meta_pl.configure(text="")
            self.playlist_combo.grid_remove()
            self.pick_row.grid_remove()
            self.sel_row.grid_remove()
            self.playlist_frame.grid_remove()
            e = info.entries[0]
            self._current_display_entry = e
            self._show_entry_meta(e)
            self.format_picker.set_formats(e.formats)
            self.format_picker.select_default_height_label(self.settings.default_quality)
            self._load_thumb(e.thumbnail)

    def _build_playlist_checks(self, entries: list[VideoEntry]) -> None:
        for w in self.playlist_frame.winfo_children():
            w.destroy()
        self._playlist_vars.clear()
        for e in entries:
            v = ctk.BooleanVar(value=True)
            self._playlist_vars.append((e, v))
            ctk.CTkCheckBox(
                self.playlist_frame, text=e.title[:100], variable=v
            ).pack(anchor="w", padx=4, pady=2)
        if entries:
            self._current_display_entry = entries[0]
            self._show_entry_meta(entries[0])

    def _show_entry_meta(self, e: VideoEntry) -> None:
        self.meta_title.configure(text=e.title[:120])
        dur = format_duration(float(e.duration) if e.duration else None)
        ch = e.channel or "—"
        self.meta_sub.configure(text=f"{ch} · {dur}")

    def _on_playlist_combo(self, choice: str) -> None:
        if not self._video_info or not self._video_info.is_playlist:
            return
        head = choice.split(" · ", 1)[0].strip()
        try:
            idx = int(head) - 1
        except ValueError:
            return
        if not (0 <= idx < len(self._video_info.entries)):
            return
        e = self._video_info.entries[idx]
        self._current_display_entry = e
        self._show_entry_meta(e)
        self._load_thumb(e.thumbnail)
        self._load_formats_async(e.url)

    def _load_formats_async(self, url: str) -> None:
        if self._video_info and self._video_info.is_playlist:
            for e in self._video_info.entries:
                if e.url == url:
                    self._current_display_entry = e
                    break
        self.meta_pl.configure(text="Loading format list…")

        self._format_load_seq += 1
        seq = self._format_load_seq

        def work() -> None:
            try:
                fmts = fetch_formats_for_url(url)
                self.after(
                    0,
                    lambda s=seq, u=url, f=fmts: self._formats_loaded(s, u, f, None),
                )
            except Exception as e:
                self.after(
                    0,
                    lambda s=seq, u=url, err=e: self._formats_loaded(s, u, [], err),
                )

        threading.Thread(target=work, daemon=True).start()

    def _formats_loaded(
        self,
        seq: int,
        url: str,
        fmts: list[FormatOption],
        err: Exception | None,
    ) -> None:
        if seq != self._format_load_seq:
            return
        cur = self._current_display_entry
        if cur is None or cur.url != url:
            return
        if self._video_info and self._video_info.is_playlist:
            self.meta_pl.configure(
                text=f"Playlist: {self._video_info.playlist_title or '—'} "
                f"({len(self._video_info.entries)} videos)"
            )
        else:
            self.meta_pl.configure(text="")
        if self._current_display_entry:
            self._show_entry_meta(self._current_display_entry)
        if err:
            self.meta_sub.configure(text=f"Format error: {err}")
        self.format_picker.set_formats(fmts)
        self.format_picker.select_default_height_label(self.settings.default_quality)

    def _load_thumb(self, url: str | None) -> None:
        self.thumb_lbl.configure(image=None)
        self._thumb_load_seq += 1
        seq = self._thumb_load_seq
        if not url or not is_allowed_thumbnail_url(url):
            return

        def work() -> None:
            try:
                r = requests.get(url, timeout=15)
                r.raise_for_status()
                im = Image.open(BytesIO(r.content)).convert("RGB")
                im.thumbnail((320, 180))
                self.after(0, lambda s=seq, img=im: self._set_thumb_image(s, img))
            except Exception:
                logger.debug("Thumbnail load failed", exc_info=True)

        threading.Thread(target=work, daemon=True).start()

    def _set_thumb_image(self, seq: int, im: Image.Image) -> None:
        if seq != self._thumb_load_seq:
            return
        self._thumb_img = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
        self.thumb_lbl.configure(image=self._thumb_img, text="")

    def _select_all_pl(self) -> None:
        for _, v in self._playlist_vars:
            v.set(True)

    def _select_none_pl(self) -> None:
        for _, v in self._playlist_vars:
            v.set(False)

    def _enqueue_download(self) -> None:
        import tkinter.messagebox as mb

        if not self._video_info:
            return
        fmt = self.format_picker.get_selection()
        if not fmt:
            return
        out = (self.settings.output_dir or "").strip()
        if not out:
            mb.showwarning(
                "Output folder",
                "Choose an output folder in the Settings tab before downloading.",
            )
            return
        try:
            Path(out).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            mb.showerror("Output folder", str(e))
            return

        entries: list[VideoEntry]
        if self._video_info.is_playlist:
            entries = [e for e, v in self._playlist_vars if v.get()]
        else:
            entries = self._video_info.entries

        if not entries:
            return

        for e in entries:
            if not is_allowed_video_url(e.url):
                mb.showerror(
                    "Download",
                    "One or more entries use a URL that is not allowed. "
                    "Only YouTube links are supported.",
                )
                return

        for e in entries:
            task = DownloadTask(
                task_id=str(uuid.uuid4()),
                url=e.url,
                title=e.title,
                format_spec=fmt.format_spec,
                format_label=fmt.label,
                output_dir=out,
                is_audio_only=fmt.is_audio_only,
                mp3_bitrate_kbps=fmt.mp3_bitrate_kbps,
            )
            self.queue_mgr.submit(task, fmt)

        self.tab.set("Active downloads")

    def _poll_queue(self) -> None:
        self.queue_mgr.poll_updates()
        self.after(150, self._poll_queue)

    def _on_task_update(self, task: DownloadTask) -> None:
        self.queue_view.upsert_task(task)
        if task.status == "completed" and task.task_id not in self._history_logged:
            self._history_logged.add(task.task_id)
            sz = None
            fp = task.output_file
            if fp and os.path.isfile(fp):
                try:
                    sz = os.path.getsize(fp)
                except OSError:
                    sz = None
            history.add_record(
                task.url,
                task.title,
                task.format_label,
                fp,
                sz,
                "completed",
            )
            if self.settings.minimize_to_tray and (
                not self.winfo_viewable() or self.state() == "withdrawn"
            ):
                self._toast("Download complete", task.title[:80])
        elif task.status == "failed" and task.task_id not in self._history_logged:
            self._history_logged.add(task.task_id)
            history.add_record(
                task.url,
                task.title,
                task.format_label,
                None,
                None,
                "failed",
            )

    def _toast(self, title: str, body: str) -> None:
        if _HAS_TOAST and _toaster is not None:
            try:
                _toaster.show_toast(title, body, duration=5, threaded=True)
            except Exception:
                pass

    def _on_unmap(self, _evt=None) -> None:
        if not self.settings.minimize_to_tray:
            return
        if not _HAS_PYSTRAY:
            return
        try:
            if self.state() == "iconic" or self.wm_state() == "iconic":
                self.after(100, self._hide_to_tray)
        except Exception:
            pass

    def _hide_to_tray(self) -> None:
        self.withdraw()
        self._ensure_tray()

    def _ensure_tray(self) -> None:
        if not _HAS_PYSTRAY or self._tray_started:
            return
        self._tray_started = True

        def run() -> None:
            icon_path = resource_base_dir() / "assets" / "icon.ico"
            if not icon_path.is_file():
                im = Image.new("RGB", (64, 64), color=(200, 40, 40))
            else:
                im = Image.open(icon_path).convert("RGBA")

            def on_show(icon, _item) -> None:
                self.after(0, self._show_from_tray)

            def on_quit(icon, _item) -> None:
                icon.stop()
                self.after(0, self.destroy)

            menu = pystray.Menu(
                item("Show", on_show),
                item("Quit", on_quit),
            )
            ico = pystray.Icon("youtube_dl_gui", im, "YouTube Downloader", menu)
            self._tray_icon = ico
            ico.run()

        self._tray_thread = threading.Thread(target=run, daemon=True)
        self._tray_thread.start()

    def _show_from_tray(self) -> None:
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))

    def _on_close(self) -> None:
        if self._tray_icon is not None and _HAS_PYSTRAY:
            try:
                cast_icon = self._tray_icon
                cast_icon.stop()  # type: ignore[attr-defined]
            except Exception:
                pass
        self.destroy()

    def run(self) -> None:
        self.mainloop()


def main() -> None:
    YouTubeDownloaderApp().run()


if __name__ == "__main__":
    main()
