import json
import subprocess
from pathlib import Path

import pytest

from media.app import prepare


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def video_stream(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                   "-show_streams", "-of", "json", str(path)])
    return json.loads(out)["streams"][0]


def test_hevc_portrait_mov_becomes_upright_h264(tmp_path):
    raw, src = tmp_path / "raw.mp4", tmp_path / "phone.mov"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=2",
           "-f", "lavfi", "-i", "sine=duration=2",
           "-c:v", "libx265", "-x265-params", "log-level=none", "-c:a", "aac", "-shortest", raw)
    ffmpeg("-display_rotation", "90", "-i", raw, "-c", "copy", src)

    result = prepare(src, tmp_path / "out")

    for path in [result["playback"], result["chunks"][0]["video"]]:
        s = video_stream(path)
        assert s["codec_name"] == "h264"
        assert s["height"] > s["width"]
        assert not any("rotation" in d for d in s.get("side_data_list", []))
    assert Path(result["chunks"][0]["audio"]).stat().st_size > 1000


def test_video_without_audio_stream(tmp_path):
    src = tmp_path / "silent.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=2", "-c:v", "libx264", src)
    result = prepare(src, tmp_path / "out")
    assert [c["audio"] for c in result["chunks"]] == [None]


def test_video_over_the_length_limit_is_refused(tmp_path):
    src = tmp_path / "long.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=64x64:rate=1:duration=5", "-c:v", "libx264", src)
    with pytest.raises(ValueError, match="longer than"):
        prepare(src, tmp_path / "out", max_s=3)


def test_step_thumbnail_is_480_wide_and_none_past_the_end(tmp_path):
    from media.app import thumbnail
    src = tmp_path / "v.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=1280x720:rate=10:duration=3", "-pix_fmt", "yuv420p", src)
    assert thumbnail(src, 1.5, tmp_path / "s1.jpg")
    assert video_stream(tmp_path / "s1.jpg")["width"] == 480
    assert not thumbnail(src, 30, tmp_path / "s2.jpg")
