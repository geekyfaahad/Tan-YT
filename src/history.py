from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from src.settings import settings_dir


@dataclass
class HistoryRow:
    id: int
    url: str
    title: Optional[str]
    format_label: Optional[str]
    file_path: Optional[str]
    file_size: Optional[int]
    status: str
    created_at: str


def db_path() -> Path:
    return settings_dir() / "history.sqlite3"


_schema_ready = False


def _ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    init_db()
    _schema_ready = True


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path()))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    global _schema_ready
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                title TEXT,
                format TEXT,
                file_path TEXT,
                file_size INTEGER,
                status TEXT DEFAULT 'completed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    _schema_ready = True


def add_record(
    url: str,
    title: Optional[str],
    format_label: Optional[str],
    file_path: Optional[str],
    file_size: Optional[int],
    status: str = "completed",
) -> None:
    _ensure_schema()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO downloads (url, title, format, file_path, file_size, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (url, title, format_label, file_path, file_size, status),
        )
        conn.commit()


def list_recent(limit: int = 200) -> list[HistoryRow]:
    _ensure_schema()
    with _connect() as conn:
        cur = conn.execute(
            """
            SELECT id, url, title, format, file_path, file_size, status, created_at
            FROM downloads
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = []
        for r in cur.fetchall():
            rows.append(
                HistoryRow(
                    id=r["id"],
                    url=r["url"],
                    title=r["title"],
                    format_label=r["format"],
                    file_path=r["file_path"],
                    file_size=r["file_size"],
                    status=r["status"] or "completed",
                    created_at=str(r["created_at"]),
                )
            )
        return rows


def row_to_dict(row: HistoryRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "url": row.url,
        "title": row.title,
        "format": row.format_label,
        "file_path": row.file_path,
        "file_size": row.file_size,
        "status": row.status,
        "created_at": row.created_at,
    }
