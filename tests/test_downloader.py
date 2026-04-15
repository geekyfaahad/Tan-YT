from src.downloader import build_format_options


def test_build_format_options_empty():
    opts = build_format_options([])
    assert opts == []


def test_build_format_options_includes_mp3():
    fake = [
        {
            "format_id": "140",
            "vcodec": "none",
            "acodec": "mp4a.40.2",
            "abr": 128,
            "height": None,
        },
        {
            "format_id": "399",
            "vcodec": "avc1.640028",
            "acodec": "none",
            "height": 1080,
            "tbr": 5000,
        },
    ]
    opts = build_format_options(fake)
    labels = [o.label for o in opts]
    assert any("MP3" in x for x in labels)
