from __future__ import annotations

import customtkinter as ctk


class UrlInputFrame(ctk.CTkFrame):
    def __init__(
        self,
        master,
        on_fetch_clicked,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self._on_fetch = on_fetch_clicked

        self.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text="Paste YouTube URL (video, Short, or playlist)",
            height=40,
            font=ctk.CTkFont(family="Segoe UI", size=14),
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=8)
        self.entry.bind("<Button-1>", self._on_entry_click)

        self.fetch_btn = ctk.CTkButton(
            self, text="Fetch", width=110, height=40,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            cursor="hand2",
            command=self._fetch
        )
        self.fetch_btn.grid(row=0, column=1, pady=8)

    def get_url(self) -> str:
        return self.entry.get().strip()

    def set_busy(self, busy: bool) -> None:
        self.fetch_btn.configure(state="disabled" if busy else "normal")

    def _fetch(self) -> None:
        self._on_fetch(self.get_url())

    def _on_entry_click(self, event) -> None:
        try:
            clip = self.clipboard_get().strip()
            if not self.entry.get() and ("youtube.com" in clip or "youtu.be" in clip):
                self.entry.delete(0, "end")
                self.entry.insert(0, clip)
        except Exception:
            pass
