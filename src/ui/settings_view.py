from __future__ import annotations

import tkinter.filedialog as fd
import customtkinter as ctk

from src.settings import AppSettings


class SettingsViewFrame(ctk.CTkFrame):
    def __init__(
        self,
        master,
        settings: AppSettings,
        on_save,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self._settings = settings
        self._on_save = on_save

        self.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self, text="Output folder").grid(
            row=0, column=0, sticky="w", padx=12, pady=8
        )
        self.out_var = ctk.StringVar(value=settings.output_dir)
        self.out_entry = ctk.CTkEntry(self, textvariable=self.out_var)
        self.out_entry.grid(row=0, column=1, sticky="ew", padx=8, pady=8)
        ctk.CTkButton(
            self, text="Browse…", width=90,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2", command=self._browse
        ).grid(row=0, column=2, padx=12, pady=8)

        ctk.CTkLabel(self, text="Max concurrent downloads").grid(
            row=1, column=0, sticky="w", padx=12, pady=8
        )
        self.concurrent = ctk.CTkSlider(self, from_=1, to=8, number_of_steps=7)
        self.concurrent.set(float(settings.max_concurrent))
        self.concurrent.grid(row=1, column=1, sticky="ew", padx=8, pady=8)
        self._conc_lbl = ctk.CTkLabel(self, text=str(settings.max_concurrent))
        self._conc_lbl.grid(row=1, column=2, padx=12)
        self.concurrent.configure(
            command=lambda v: self._conc_lbl.configure(text=str(int(round(float(v)))))
        )

        ctk.CTkLabel(self, text="Default quality hint").grid(
            row=2, column=0, sticky="w", padx=12, pady=8
        )
        self.quality = ctk.CTkComboBox(
            self,
            values=["4K", "1440p", "1080p", "720p", "480p", "360p", "best audio"],
        )
        self.quality.set(settings.default_quality)
        self.quality.grid(row=2, column=1, sticky="w", padx=8, pady=8)

        ctk.CTkLabel(self, text="Theme").grid(
            row=3, column=0, sticky="w", padx=12, pady=8
        )
        self.theme = ctk.CTkComboBox(self, values=["dark", "light", "system"])
        self.theme.set(settings.theme)
        self.theme.grid(row=3, column=1, sticky="w", padx=8, pady=8)

        self.tray_var = ctk.BooleanVar(value=settings.minimize_to_tray)
        self.tray_chk = ctk.CTkCheckBox(
            self, text="Minimize to system tray", variable=self.tray_var
        )
        self.tray_chk.grid(row=4, column=0, columnspan=2, sticky="w", padx=12, pady=8)

        ctk.CTkButton(
            self, text="Save settings",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2", command=self._save
        ).grid(row=5, column=0, columnspan=3, pady=16)

        ctk.CTkButton(
            self,
            text="Update yt-dlp (pip)",
            fg_color="gray40",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2",
            command=self._pip_update,
        ).grid(row=6, column=0, columnspan=3, pady=4)

    def _browse(self) -> None:
        d = fd.askdirectory(initialdir=self.out_var.get() or None)
        if d:
            self.out_var.set(d)

    def _save(self) -> None:
        s = AppSettings(
            output_dir=self.out_var.get().strip(),
            max_concurrent=int(round(self.concurrent.get())),
            default_quality=self.quality.get(),
            theme=self.theme.get(),
            minimize_to_tray=bool(self.tray_var.get()),
        )
        self._on_save(s)

    def _pip_update(self) -> None:
        from src import downloader

        ok, msg = downloader.update_yt_dlp()
        import tkinter.messagebox as mb

        mb.showinfo("yt-dlp", msg if ok else f"Update failed:\n{msg}")
