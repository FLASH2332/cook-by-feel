"""Phone and browser video shapes through the ffmpeg code paths (small clips made with ffmpeg in the test)."""
import json
import subprocess
from pathlib import Path

import pytest

from handlers import openai_compat, pipeline
from media import app


def encoders() -> str:
    return subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout


def make(path: Path, *, size="320x180", rate=10, seconds=2, video=("libx264",), audio=("aac",), pre=(), post=()):
    needs = [video[0], *(audio[:1] if audio else [])]
    have = encoders()
    for codec in needs:
        if f" {codec} " not in have:
            pytest.skip(f"ffmpeg has no {codec}")
    inputs = ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]
    if audio:
        inputs += ["-f", "lavfi", "-i", f"sine=duration={seconds}:sample_rate=48000"]
    app.ffmpeg(*pre, *inputs, "-c:v", *video, *(["-c:a", *audio] if audio else []), *post, path)
    return path


def info(path: Path) -> dict:
    out = json.loads(app.ffprobe("-show_entries", "format=duration:stream=codec_type,codec_name,width,height,sample_rate",
                                 "-of", "json", path))
    return {"duration": float(out["format"]["duration"]),
            **{s["codec_type"]: s for s in out["streams"]}}


def test_ffmpeg_failure_names_the_reason_and_hides_paths(tmp_path):
    (tmp_path / "bad.mp4").write_bytes(b"not a video" * 100)
    with pytest.raises(RuntimeError) as e:
        app.ffmpeg("-i", tmp_path / "bad.mp4", tmp_path / "out.mp4")
    assert "ffmpeg failed (exit" in str(e.value) and "Invalid data" in str(e.value)
    assert str(tmp_path) not in str(e.value) and "bad.mp4" in str(e.value)


def test_ffprobe_failure_is_a_readable_error(tmp_path):
    (tmp_path / "bad.mp4").write_bytes(b"x" * 500)
    with pytest.raises(RuntimeError, match="ffprobe failed"):
        app.split(tmp_path / "bad.mp4", tmp_path / "p")


def test_file_without_video_is_refused_clearly(tmp_path):
    src = tmp_path / "a.m4a"
    app.ffmpeg("-f", "lavfi", "-i", "sine=duration=2", "-c:a", "aac", src)
    with pytest.raises(ValueError, match="no video track"):
        app.split(src, tmp_path / "p")


def test_failed_status_keeps_the_end_of_a_long_error(monkeypatch):
    seen = {}

    class S:
        def update(self, rid, **kw):
            seen.update(kw)
    monkeypatch.setattr(pipeline, "_store", lambda: S())
    cause = json.dumps({"errorMessage": "ffmpeg failed (exit 183): " + "x" * 500 + " | moov atom not found"})
    pipeline.fail({"id": "r", "error": {"Error": "RuntimeError", "Cause": cause}}, None)
    assert "ffmpeg failed" in seen["stage"] and "moov atom not found" in seen["stage"]


def test_webm_upload_is_split_by_re_encoding(tmp_path):
    src = make(tmp_path / "rec.webm", video=("libvpx", "-deadline", "realtime", "-cpu-used", "8"), audio=("libopus",))
    result = app.split(src, tmp_path / "p")
    assert info(Path(result["parts"][0]["path"]))["video"]["codec_name"] == "h264"
    out = app.cut(Path(result["parts"][0]["path"]), tmp_path / "c", 0, result["has_audio"])
    assert info(out["playback"])["audio"]["codec_name"] == "aac"


def test_sparse_keyframes_are_cut_by_re_encoding(tmp_path):
    src = make(tmp_path / "long.mp4", size="160x90", rate=2, seconds=400, audio=("aac", "-b:a", "16k"),
               post=("-g", "3000", "-keyint_min", "3000", "-sc_threshold", "0", "-preset", "ultrafast"))
    result = app.split(src, tmp_path / "p")
    lengths = [p["end_s"] - p["start_s"] for p in result["parts"]]
    assert len(lengths) == 5 and max(lengths) < 100 and abs(sum(lengths) - 400) < 1


@pytest.mark.parametrize("rotation", [90, -90, 180])
def test_rotation_survives_split_and_cut(tmp_path, rotation):
    raw = make(tmp_path / "raw.mp4", size="180x320")
    src = tmp_path / "phone.mov"
    app.ffmpeg("-display_rotation", rotation, "-i", raw, "-c", "copy", src)
    result = app.split(src, tmp_path / "p")
    out = app.cut(Path(result["parts"][0]["path"]), tmp_path / "c", 0, True)
    v = info(out["playback"])["video"]
    assert (v["width"] > v["height"]) == (rotation != 180)


def test_hevc_10_bit_pcm_part_is_cut_to_8_bit_h264(tmp_path):
    src = make(tmp_path / "hdr.mov", video=("libx265", "-x265-params", "log-level=none", "-pix_fmt", "yuv420p10le"),
               audio=("pcm_s16le",))
    result = app.split(src, tmp_path / "p")
    out = app.cut(Path(result["parts"][0]["path"]), tmp_path / "c", 0, True)
    for path in (out["playback"], out["video"]):
        assert info(path)["video"]["codec_name"] == "h264"
    assert info(out["audio"])["audio"]["sample_rate"] == "16000"


def test_concat_of_unlike_parts_is_one_uniform_recording(tmp_path):
    landscape = make(tmp_path / "a.mp4", size="320x180", seconds=2)
    portrait_silent = make(tmp_path / "b.mp4", size="180x320", seconds=2, audio=None)
    webm = make(tmp_path / "c.webm", size="320x180", seconds=2, video=("libvpx", "-deadline", "realtime"),
                audio=("libopus",))
    played = []
    for i, src in enumerate((landscape, portrait_silent, webm)):
        played.append(Path(app.prepare(src, tmp_path / f"o{i}")["playback"]))
    app.concat(played, tmp_path / "joined.mp4")
    j = info(tmp_path / "joined.mp4")
    assert abs(j["duration"] - 6) < 0.3
    assert j["audio"]["sample_rate"] == "44100" and (j["video"]["width"], j["video"]["height"]) == (320, 180)
    assert abs(float(app.ffprobe("-select_streams", "a:0", "-show_entries", "stream=duration", "-of", "csv=p=0",
                                 tmp_path / "joined.mp4")) - 6) < 0.3


def test_concat_of_like_parts_is_copied(tmp_path):
    a, b = (make(tmp_path / f"{n}.mp4") for n in "ab")
    app.concat([a, b], tmp_path / "j.mp4")
    assert abs(info(tmp_path / "j.mp4")["duration"] - 4) < 0.3


@pytest.mark.parametrize("seconds", [0.5, 1])
def test_frames_for_a_clip_shorter_than_the_sampling_step(tmp_path, seconds):
    src = make(tmp_path / "s.mp4", seconds=seconds)
    assert len(openai_compat.video_frames(src.read_bytes())) >= 1


def test_thumbnail_of_a_tiny_portrait_clip(tmp_path):
    src = make(tmp_path / "t.mp4", size="64x112", audio=None)
    assert app.thumbnail(src, 0.5, tmp_path / "t.jpg")
    assert info(tmp_path / "t.jpg")["video"]["width"] == 480


def test_timecode_data_track_does_not_stop_the_split(tmp_path):
    src = make(tmp_path / "tc.mov", post=("-timecode", "01:00:00:00"))
    if "data" not in info(src):
        pytest.skip("this ffmpeg writes no timecode track")
    assert app.split(src, tmp_path / "p")["parts"]
