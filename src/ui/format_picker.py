from __future__ import annotations

import customtkinter as ctk

from src.models import FormatOption
from src.utils import format_bytes


class FormatPickerFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, height=200, **kwargs)
        self._options: list[FormatOption] = []
        self._var = ctk.StringVar(value="")
        self._radios: list[ctk.CTkRadioButton] = []

    def set_formats(self, options: list[FormatOption]) -> None:
        for w in self._radios:
            w.destroy()
        self._radios.clear()
        self._options = list(options)
        if not options:
            self._var.set("")
            return
        for i, opt in enumerate(options):
            label = opt.label
            if opt.estimated_bytes is not None:
                label += f" (~{format_bytes(float(opt.estimated_bytes))})"
            rb = ctk.CTkRadioButton(
                self,
                text=label,
                variable=self._var,
                value=str(i),
                font=ctk.CTkFont(family="Segoe UI", size=13),
                cursor="hand2"
            )
            rb.pack(anchor="w", padx=8, pady=4)
            self._radios.append(rb)
        self._var.set("0")

    def get_selection(self) -> FormatOption | None:
        if not self._options:
            return None
        v = self._var.get()
        if not v:
            return None
        try:
            idx = int(v)
        except ValueError:
            return None
        if 0 <= idx < len(self._options):
            return self._options[idx]
        return None

    def select_default_height_label(self, default_quality: str) -> None:
        """default_quality e.g. '1080p', '720p', 'best'"""
        if not self._options:
            return
        dq = default_quality.lower().replace(" ", "")
        for i, o in enumerate(self._options):
            if o.is_audio_only:
                continue
            lbl = o.label.lower()
            if dq in lbl or (dq == "4k" and "4k" in lbl):
                self._var.set(str(i))
                return
        self._var.set("0")
