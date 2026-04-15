from __future__ import annotations

import customtkinter as ctk

from src.models import DownloadTask
from src.ui.progress_card import ProgressCard


class QueueViewFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, height=280, **kwargs)
        self._cards: dict[str, ProgressCard] = {}

    def upsert_task(self, task: DownloadTask) -> None:
        card = self._cards.get(task.task_id)
        if card is None:
            card = ProgressCard(self, task)
            card.pack(fill="x", padx=4, pady=6)
            self._cards[task.task_id] = card
        else:
            card.update_from_task(task)
