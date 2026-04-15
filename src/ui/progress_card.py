from __future__ import annotations

import customtkinter as ctk

from src.models import DownloadTask
from src.utils import format_bytes, format_eta


class ProgressCard(ctk.CTkFrame):
    def __init__(self, master, task: DownloadTask, **kwargs):
        super().__init__(master, **kwargs)
        self.task_id = task.task_id

        self.title_l = ctk.CTkLabel(
            self, text=task.title[:90], anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold")
        )
        self.title_l.pack(fill="x", padx=10, pady=(8, 2))

        self.status_l = ctk.CTkLabel(
            self, text="", anchor="w", font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.status_l.pack(fill="x", padx=10)

        self.bar = ctk.CTkProgressBar(self, height=10)
        self.bar.pack(fill="x", padx=10, pady=8)

        self.meta_l = ctk.CTkLabel(
            self, text="", anchor="w", font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.meta_l.pack(fill="x", padx=10, pady=(0, 8))

        self.update_from_task(task)

    def update_from_task(self, task: DownloadTask) -> None:
        err = f" — {task.error_message}" if task.error_message else ""
        self.status_l.configure(
            text=f"{task.status} · {task.format_label}{err}"
        )
        if task.total_bytes > 0:
            self.bar.set(min(1.0, task.downloaded_bytes / task.total_bytes))
        else:
            self.bar.set(1.0 if task.status == "completed" else 0.0)
        spd = f"{format_bytes(task.speed)}/s" if task.speed else "—"
        eta = format_eta(task.eta_seconds)
        self.meta_l.configure(
            text=f"{format_bytes(task.downloaded_bytes)} / {format_bytes(task.total_bytes)}"
            f"  ·  {spd}  ·  ETA {eta}"
        )
