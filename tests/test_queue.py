import time
from unittest.mock import patch

from src.models import DownloadTask, FormatOption
from src.queue_manager import QueueManager


def test_queue_manager_poll_empty():
    q = QueueManager(2)
    seen = []

    def on_task(t):
        seen.append(t.task_id)

    q.set_on_task_update(on_task)
    q.poll_updates()
    assert seen == []


def test_submit_runs_download(monkeypatch):
    q = QueueManager(2)
    fmt = FormatOption(
        label="test",
        format_spec="best",
        is_audio_only=False,
    )
    task = DownloadTask(
        task_id="t1",
        url="https://example.com",
        title="x",
        format_spec="best",
        format_label="test",
        output_dir=".",
        is_audio_only=False,
    )

    def fake_download(url, fmt, output_path, progress_callback, outtmpl=None):
        progress_callback(downloaded=1, total=10, speed=1, eta=1)
        return __import__("os").path.join(output_path, "fake.out")

    with patch("src.downloader.download", fake_download):
        q.submit(task, fmt)
        for _ in range(300):
            if task.status in ("completed", "failed"):
                break
            time.sleep(0.01)

    assert task.status == "completed"
