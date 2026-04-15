from __future__ import annotations

import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

from src import downloader
from src.models import DownloadTask, FormatOption


class QueueManager:
    def __init__(self, max_workers: int = 2) -> None:
        self._max_workers = max(1, min(8, max_workers))
        self._executor: Optional[ThreadPoolExecutor] = None
        self._lock = threading.Lock()
        self._progress_queue: queue.Queue[DownloadTask] = queue.Queue()
        self._on_task_update: Optional[Callable[[DownloadTask], None]] = None

    def set_max_workers(self, n: int) -> None:
        self._max_workers = max(1, min(8, int(n)))

    def set_on_task_update(self, fn: Optional[Callable[[DownloadTask], None]]) -> None:
        self._on_task_update = fn

    def _ensure_executor(self) -> ThreadPoolExecutor:
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=self._max_workers)
        return self._executor

    def restart_executor(self) -> None:
        with self._lock:
            if self._executor is not None:
                self._executor.shutdown(wait=False, cancel_futures=False)
                self._executor = None

    def submit(self, task: DownloadTask, format_option: FormatOption) -> None:
        ex = self._ensure_executor()
        ex.submit(self._run_download, task, format_option)

    def _notify(self, task: DownloadTask) -> None:
        self._progress_queue.put(task)

    def poll_updates(self) -> None:
        fn = self._on_task_update
        if not fn:
            while True:
                try:
                    self._progress_queue.get_nowait()
                except queue.Empty:
                    break
            return
        while True:
            try:
                t = self._progress_queue.get_nowait()
            except queue.Empty:
                break
            fn(t)

    def _run_download(self, task: DownloadTask, fmt: FormatOption) -> None:
        task.status = "downloading"
        task.error_message = None
        self._notify(task)

        def cb(
            downloaded: int = 0,
            total: int = 0,
            speed: float = 0,
            eta: Optional[float] = None,
        ) -> None:
            task.downloaded_bytes = int(downloaded or 0)
            task.total_bytes = int(total or 0)
            task.speed = float(speed or 0)
            task.eta_seconds = float(eta) if eta is not None else None
            if task.total_bytes > 0:
                task.progress = min(
                    100.0, 100.0 * task.downloaded_bytes / task.total_bytes
                )
            self._notify(task)

        try:
            out_file = downloader.download(task.url, fmt, task.output_dir, cb)
            if not out_file:
                task.status = "failed"
                task.error_message = "Download finished but output file was not reported"
                task.progress = 0.0
            else:
                task.status = "completed"
                task.progress = 100.0
                task.output_file = out_file
        except Exception as e:
            task.status = "failed"
            task.error_message = str(e)
            task.progress = 0.0
        self._notify(task)
