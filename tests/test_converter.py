import pytest

from src import converter


def test_mux_requires_ffmpeg():
    from src.utils import ffmpeg_executable

    if not ffmpeg_executable().is_file():
        pytest.skip("ffmpeg.exe not bundled")
    assert callable(converter.mux_to_mp4)
