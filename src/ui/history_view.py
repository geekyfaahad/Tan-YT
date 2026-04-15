from __future__ import annotations

import tkinter.ttk as ttk
import customtkinter as ctk

from src import history
from src.utils import format_bytes


class HistoryViewFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            self,
            columns=("format", "path", "size", "status", "date"),
            show="tree headings",
            height=14,
        )
        self.tree.heading("#0", text="Title")
        self.tree.column("#0", width=220)
        self.tree.heading("format", text="Format")
        self.tree.column("format", width=100)
        self.tree.heading("path", text="File")
        self.tree.column("path", width=260)
        self.tree.heading("size", text="Size")
        self.tree.column("size", width=80)
        self.tree.heading("status", text="Status")
        self.tree.column("status", width=80)
        self.tree.heading("date", text="Date")
        self.tree.column("date", width=140)

        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        scroll.grid(row=0, column=1, sticky="ns", pady=8)

        refresh = ctk.CTkButton(
            self, text="Refresh",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            cursor="hand2", command=self.refresh
        )
        refresh.grid(row=1, column=0, columnspan=2, pady=(0, 8))

    def refresh(self) -> None:
        for i in self.tree.get_children():
            self.tree.delete(i)
        history.init_db()
        for row in history.list_recent(300):
            sz = format_bytes(row.file_size) if row.file_size else "—"
            title = (row.title or "")[:80]
            path = (row.file_path or "")[:120]
            self.tree.insert(
                "",
                "end",
                text=title,
                values=(
                    row.format_label or "",
                    path,
                    sz,
                    row.status,
                    row.created_at,
                ),
            )
